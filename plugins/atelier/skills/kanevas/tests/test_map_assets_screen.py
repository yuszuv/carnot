"""map_assets.maplibre_sizes and map_assets.project_variables: sizes by zoom and the token project variables.

Run: python3 -m unittest tests.test_map_assets_screen -v   (from the skill folder)

The tokens are tests/fixtures/format-1-0.json (screen.zoom: reference 14, 3.78 px per mm, factor 1.41 per zoom step,
least sizes line 1, point 6, text 10). Every test changes a copy of them in memory.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `self.assertAlmostEqual`
is `assert_in_delta`; `with … as tmp:` is the block form of Dir.mktmpdir.
"""
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import map_assets  # noqa: E402
import tokens_io  # noqa: E402

KEY = "{size.stroke.regular}"     # 0.5 mm in the fixture


def fixture() -> dict:
    with open(os.path.join(FIXTURES, "format-1-0.json"), encoding="utf-8") as f:
        return json.load(f)


def zoom_rule(data: dict) -> dict:
    return data["$extensions"]["de.sternprodukt"]["screen"]["zoom"]


def stops(expression: list) -> dict:
    """['interpolate', …, z, px, z, px] → {z: px}."""
    pairs = expression[3:]
    return dict(zip(pairs[0::2], pairs[1::2]))


def sizes_of(data: dict):
    return map_assets.maplibre_sizes(tokens_io.Tokens(copy.deepcopy(data)))


class SizesTest(unittest.TestCase):
    def test_size_at_reference_is_mm_times_px_per_mm(self):
        expression = sizes_of(fixture())[KEY]
        self.assertEqual(expression[:3], ["interpolate", ["exponential", 1.41], ["zoom"]])
        self.assertEqual(stops(expression)[14], 1.89)       # 0.5 mm × 3.78 px/mm

    def test_size_grows_by_per_zoom_each_step(self):
        at = stops(sizes_of(fixture())[KEY])
        self.assertAlmostEqual(at[15], round(1.89 * 1.41, 2), places=2)
        self.assertAlmostEqual(at[16], round(1.89 * 1.41 ** 2, 2), places=2)
        self.assertAlmostEqual(at[13], round(1.89 / 1.41, 2), places=2)

    def test_stops_run_six_zoom_levels_each_way_of_the_reference(self):
        self.assertEqual(sorted(stops(sizes_of(fixture())[KEY])), list(range(8, 21)))

    def test_stops_are_kept_inside_zoom_0_to_24(self):
        data = fixture()
        zoom_rule(data)["reference"] = 2
        self.assertEqual(sorted(stops(sizes_of(data)[KEY])), list(range(0, 9)))
        zoom_rule(data)["reference"] = 22
        self.assertEqual(sorted(stops(sizes_of(data)[KEY])), list(range(16, 25)))

    def test_min_px_floors_line_sizes(self):
        data = fixture()
        sizes = sizes_of(data)
        hairline = stops(sizes["{size.stroke.hairline}"])     # 0.15 mm: 0.57 px at the reference
        self.assertEqual(min(hairline.values()), 1)
        self.assertEqual(hairline[8], 1)
        self.assertEqual(hairline[14], 1)
        self.assertAlmostEqual(hairline[20], round(0.15 * 3.78 * 1.41 ** 6, 2), places=2)   # above the floor
        self.assertEqual(min(stops(sizes["{size.clearance.hairline}"]).values()), 1)    # a clearance is a line too

    def test_no_min_px_for_a_kind_means_no_floor(self):
        data = fixture()
        del zoom_rule(data)["minPx"]["line"]
        self.assertLess(stops(sizes_of(data)["{size.stroke.hairline}"])[8], 1)
        del zoom_rule(data)["minPx"]
        self.assertLess(stops(sizes_of(data)["{size.stroke.hairline}"])[8], 1)

    def test_point_sizes_use_the_point_floor(self):
        data = fixture()
        data["size"]["symbol"] = {"poi": {"$type": "number", "$value": 0.4, "$extensions": {
            "de.sternprodukt": {"unit": "mm", "status": "derived", "evidence": "test"}}}}
        poi = stops(sizes_of(data)["{size.symbol.poi}"])
        self.assertEqual(min(poi.values()), 6)
        self.assertAlmostEqual(poi[20], round(0.4 * 3.78 * 1.41 ** 6, 2), places=2)

    def test_type_size_comes_from_the_print_size_in_pt(self):
        data = fixture()
        data["typography"] = {"label": {"$type": "typography", "$value": {
            "fontFamily": ["Fira Sans", "sans-serif"], "fontWeight": 400, "fontSize": {"value": 11, "unit": "px"},
            "lineHeight": 1.2, "letterSpacing": {"value": 0, "unit": "px"}},
            "$extensions": {"de.sternprodukt": {"printSize": "7pt", "status": "derived"}}}}
        label = stops(sizes_of(data)["{typography.label}"])
        self.assertEqual(label[14], 10)                # 7 pt = 2.47 mm = 9.33 px, lifted to the text floor
        self.assertAlmostEqual(label[16], round(7 * 25.4 / 72 * 3.78 * 1.41 ** 2, 2), places=2)

    def test_type_size_follows_an_alias_to_a_pt_step(self):
        data = fixture()
        data["size"]["type"] = {"xs": {"$type": "number", "$value": 8, "$extensions": {
            "de.sternprodukt": {"unit": "pt", "status": "derived", "evidence": "test"}}}}
        data["typography"] = {"label": {"$type": "typography", "$value": {
            "fontFamily": ["Fira Sans"], "fontWeight": 400, "fontSize": {"value": 11, "unit": "px"}},
            "$extensions": {"de.sternprodukt": {"printSize": "{size.type.xs}", "status": "derived"}}}}
        sizes = sizes_of(data)
        self.assertEqual(stops(sizes["{typography.label}"]), stops(sizes["{size.type.xs}"]))
        self.assertAlmostEqual(stops(sizes["{typography.label}"])[16], round(8 * 25.4 / 72 * 3.78 * 1.41 ** 2, 2), places=2)

    def test_type_without_a_print_size_is_left_out(self):
        data = fixture()
        data["typography"] = {"label": {"$type": "typography", "$value": {
            "fontFamily": ["Fira Sans"], "fontWeight": 400, "fontSize": {"value": 11, "unit": "px"}},
            "$extensions": {"de.sternprodukt": {"status": "derived"}}}}
        self.assertNotIn("{typography.label}", sizes_of(data))

    def test_no_zoom_rule_no_sizes(self):
        data = fixture()
        del data["$extensions"]["de.sternprodukt"]["screen"]
        self.assertIsNone(sizes_of(data))
        data["$extensions"]["de.sternprodukt"]["screen"] = {}
        self.assertIsNone(sizes_of(data))

    def test_the_source_group_is_not_a_size(self):
        data = fixture()
        data["source"]["size"] = {"stroke": {"thin": {"$type": "number", "$value": 0.2, "$extensions": {
            "de.sternprodukt": {"unit": "mm", "status": "measured", "evidence": "test"}}}}}
        self.assertNotIn("{source.size.stroke.thin}", sizes_of(data))


class ProjectVariablesTest(unittest.TestCase):
    def variables(self, data: dict = None) -> dict:
        return map_assets.project_variables(tokens_io.Tokens(copy.deepcopy(data or fixture())))

    def test_project_variables_cover_roles_and_sizes(self):
        data = fixture()
        data["role"]["map"]["water"] = {"$type": "color", "$value": "{palette.meadow}"}
        variables = self.variables(data)
        self.assertEqual(variables["tok_role_map_water"], {"token": "role.map.water", "value": "#c9d6a8", "unit": None})
        self.assertEqual(variables["tok_size_stroke_regular"], {"token": "size.stroke.regular", "value": 0.5, "unit": "mm"})
        self.assertEqual(variables["tok_size_clearance_hairline"], {"token": "size.clearance.hairline", "value": 0.15, "unit": "mm"})
        # a role that aliases a source tone is written as the colour it resolves to
        self.assertEqual(variables["tok_role_map_track"]["token"], "role.map.track")
        self.assertRegex(variables["tok_role_map_track"]["value"], r"^#[0-9a-f]{6}$")

    def test_only_roles_and_sizes_have_a_variable(self):
        names = set(self.variables())
        self.assertEqual({n for n in names if not n.startswith(("tok_role_", "tok_size_"))}, set())
        self.assertNotIn("tok_palette_meadow", names)
        self.assertNotIn("tok_source_palette_violet", names)

    def test_typography_has_no_variable(self):
        data = fixture()
        data["typography"] = {"label": {"$type": "typography", "$value": {"fontFamily": ["Fira Sans"], "fontWeight": 400,
            "fontSize": {"value": 11, "unit": "px"}}, "$extensions": {"de.sternprodukt": {"printSize": "7pt"}}}}
        self.assertFalse([n for n in self.variables(data) if "typography" in n or "label" in n])

    def test_a_pt_step_carries_its_pt_unit(self):
        data = fixture()
        data["size"]["type"] = {"xs": {"$type": "number", "$value": 8, "$extensions": {
            "de.sternprodukt": {"unit": "pt", "status": "derived", "evidence": "test"}}}}
        self.assertEqual(self.variables(data)["tok_size_type_xs"], {"token": "size.type.xs", "value": 8, "unit": "pt"})

    def test_variable_name_replaces_dots_and_dashes(self):
        self.assertEqual(tokens_io.variable_name("size.stroke.extra-thin"), "tok_size_stroke_extra_thin")
        data = fixture()
        data["size"]["stroke"]["extra-thin"] = copy.deepcopy(data["size"]["stroke"]["hairline"])
        self.assertIn("tok_size_stroke_extra_thin", self.variables(data))

    def test_two_paths_with_one_variable_name_are_an_error(self):
        data = fixture()
        data["size"]["stroke"]["a-b"] = copy.deepcopy(data["size"]["stroke"]["regular"])
        data["size"]["stroke"]["a"] = {"b": copy.deepcopy(data["size"]["stroke"]["regular"])}
        T = tokens_io.Tokens(data)
        variables = map_assets.project_variables(T)
        self.assertEqual(len(T.errors), 1)
        self.assertIn("tok_size_stroke_a_b", T.errors[0])
        self.assertIn("size.stroke.a-b", T.errors[0])
        self.assertIn("size.stroke.a.b", T.errors[0])
        self.assertEqual(variables["tok_size_stroke_a_b"]["token"], "size.stroke.a-b")    # the first one stays

    def test_distinct_names_are_no_error(self):
        T = tokens_io.Tokens(fixture())
        map_assets.project_variables(T)
        self.assertEqual(T.errors, [])


if __name__ == "__main__":
    unittest.main()
