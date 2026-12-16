"""Tests for the token format version (formatVersion 1.0) and the migration of 0.x files.

Run: python3 -m unittest tests.test_format -v   (from the skill folder)

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "build_tokens.py")
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from build_tokens import Tokens, require, print_settings, check_greyscale, groups_with  # noqa: E402


def run_build(data: dict, name: str = "report.md"):
    """Write data to a temp tokens.json (with the fixtures' symbols/ beside it), run build_tokens --check, return (the finished process, the file `name`).

    The file is "" when the run wrote none (a crash). The process holds returncode, stdout and stderr."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "tokens.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        shutil.copytree(os.path.join(HERE, "fixtures", "symbols"), os.path.join(tmp, "symbols"))   # tiles and symbol drawings, beside the tokens
        out = os.path.join(tmp, "build")
        run = subprocess.run([sys.executable, SCRIPT, path, "--out", out, "--check"], capture_output=True, encoding="utf-8")
        try:
            with open(os.path.join(out, name), encoding="utf-8") as f:
                report = f.read()
        except FileNotFoundError:
            report = ""
        return run, report


def build(data: dict, name: str = "report.md"):
    """run_build, reduced to (exit code, stdout, the file `name`)."""
    run, report = run_build(data, name)
    return run.returncode, run.stdout, report


def fixture(name: str) -> dict:
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as f:
        return json.load(f)


def ext_of(data: dict) -> dict:
    return data["$extensions"]["de.sternprodukt"]


class FormatVersionTest(unittest.TestCase):
    def test_format_1_0_fixture_passes(self):
        code, out, report = build(fixture("format-1-0.json"))
        self.assertEqual(code, 0, out)
        self.assertIn("**Format:** 1.0", report)

    def test_unknown_version_fails(self):
        data = fixture("format-1-0.json"); ext_of(data)["formatVersion"] = "2.0"
        code, out, _ = build(data)
        self.assertEqual(code, 1)
        self.assertIn("formatVersion '2.0' is unknown", out)

    def test_numeric_version_asks_for_the_string(self):
        data = fixture("format-1-0.json"); ext_of(data)["formatVersion"] = 1.0
        code, out, _ = build(data)
        self.assertEqual(code, 1)
        self.assertIn('formatVersion 1.0 is unknown; write the string "1.0"', out)

    def test_legacy_file_passes_with_migration_warnings(self):   # Review Focus 1
        data = fixture("tailored.json"); ext_of(data)["map"] = {"scale": "1:25000"}
        add_area(data, "pale", "#e8e8e8")   # a tint with meaning at luma 0.91
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("**Format:** 0.x", report)
        self.assertIn("group and order", out)
        self.assertIn("(required from format 1.0)", out)
        self.assertIn("needs a widthMeaning", out)
        self.assertIn("products", out)
        self.assertIn("luma 0.9", out)
        self.assertIn("special symbol needs svg", out)
        self.assertIn("format 0.x: see tokens-format.md, Changes from 0.x", out)   # the pointer, where --check is read

    def test_format_1_0_file_has_no_pointer_to_the_changes(self):
        code, out, _ = build(fixture("format-1-0.json"))
        self.assertNotIn("Changes from 0.x", out)

    def test_require_warns_in_legacy_and_fails_in_1_0(self):
        T = Tokens({}); T.strict = False; require(T, False, "x needed")
        self.assertEqual((T.errors, T.warnings), ([], ["x needed (required from format 1.0)"]))
        T = Tokens({}); T.strict = True; require(T, False, "x needed")
        self.assertEqual(T.errors, ["x needed"])


def symbol_of(data: dict, name: str) -> dict:
    return data["symbol"][name]["$extensions"]["de.sternprodukt"]["symbol"]


def add_area(data: dict, name: str, hex_colour: str, layers: list = None, group: str = "Land use", **symbol_keys) -> None:
    """Add palette.<name>, role.map.<name> and an area symbol <name> whose fill is that role.

    `layers` replaces the single fill layer; `symbol_keys` (touches, order …) go into the symbol object."""
    data["palette"][name] = {"$type": "color", "$value": {"hex": hex_colour},
                             "$extensions": {"de.sternprodukt": {"status": "assumed", "evidence": "test"}}}
    data["role"].setdefault("map", {})[name] = {"$type": "color", "$value": "{palette.%s}" % name}
    symbol = {"form": "area", "group": group, "order": len(data["symbol"]) + 1,
              "layers": layers or [{"kind": "fill", "color": "{role.map.%s}" % name}]}
    symbol.update(symbol_keys)
    data["symbol"][name] = {"$extensions": {"de.sternprodukt": {"symbol": symbol}}}


class SymbolSchemaTest(unittest.TestCase):
    def test_missing_group_and_order_fail_in_1_0(self):
        data = fixture("format-1-0.json")
        del symbol_of(data, "track")["group"], symbol_of(data, "track")["order"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.track: group and order", out)

    def test_order_must_be_a_number(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["order"] = "first"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("group and order", out)

    def test_same_order_twice_in_a_group_warns(self):
        data = fixture("format-1-0.json"); symbol_of(data, "scale-bar")["group"] = "Transport"
        symbol_of(data, "scale-bar")["order"] = symbol_of(data, "track")["order"]
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("share order", out)

    def test_unknown_form_is_an_error_in_both_versions(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["form"] = "volume"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.track: form 'volume' is not one of", out)
        data = fixture("tailored.json"); symbol_of(data, "track")["form"] = "volume"
        self.assertEqual(build(data)[0], 1)

    def test_ticks_without_tick_length_fails(self):
        data = fixture("format-1-0.json")
        symbol_of(data, "track")["layers"].append({"kind": "ticks", "interval": 3, "tick": {"width": 0.3, "color": "{role.map.track}"}})
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("tick.length", out)

    def test_unknown_layer_kind_is_an_error_not_a_crash(self):
        data = fixture("format-1-0.json")
        symbol_of(data, "track")["layers"].append({"kind": "glow", "color": "{role.map.track}"})
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("unknown layer kind glow", run.stdout)
        self.assertNotIn("Traceback", run.stderr)

    def test_point_symbol_with_line_layer_reported(self):
        data = fixture("format-1-0.json")
        data["symbol"]["well"] = {"$description": "Well", "$extensions": {"de.sternprodukt": {"symbol": {
            "form": "point", "group": "Sights", "order": 7,
            "layers": [{"kind": "line", "width": 0.4, "color": "{role.map.track}"},
                       {"kind": "marker", "size": 2, "color": "{role.map.track}"}]}}}}
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("point symbol well: layer kind line is not drawn in a point", run.stdout)
        self.assertNotIn("Traceback", run.stderr)
        self.assertNotIn("point symbol well: layer kind marker", run.stdout)    # the marker is what a point is
        with tempfile.TemporaryDirectory() as tmp:                              # the specimens draw the marker and skip the line
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            shutil.copytree(os.path.join(HERE, "fixtures", "symbols"), os.path.join(tmp, "symbols"))
            specimens = subprocess.run([sys.executable, os.path.join(HERE, "..", "scripts", "build_specimens.py"), path, "--out",
                                        os.path.join(tmp, "ds")], capture_output=True, encoding="utf-8")
            self.assertEqual(specimens.returncode, 0, specimens.stderr)
            self.assertNotIn("Traceback", specimens.stderr)
            with open(os.path.join(tmp, "ds", "components", "E0_Legend", "preview.html"), encoding="utf-8") as f:
                self.assertIn("<circle", f.read())

    def test_unknown_layer_key_warns(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["layers"][1]["glow"] = 1
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("unknown key glow", out)

    def test_casing_on_a_stroke_step_fails(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["layers"][0]["width"] = "{size.stroke.hairline}"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("casing width needs a clearance-per-side step, {size.stroke.hairline} is stroke", out)

    def test_clearance_step_under_a_line_fails(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["layers"][1]["width"] = "{size.clearance.hairline}"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("line width needs a stroke step, {size.clearance.hairline} is clearance-per-side", out)

    def test_step_without_width_meaning_fails_in_1_0(self):
        data = fixture("format-1-0.json"); del data["size"]["stroke"]["regular"]["$extensions"]["de.sternprodukt"]["widthMeaning"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("needs a widthMeaning", out)

    def test_unknown_width_meaning_fails(self):
        data = fixture("format-1-0.json"); data["size"]["stroke"]["regular"]["$extensions"]["de.sternprodukt"]["widthMeaning"] = "total"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("widthMeaning 'total' of {size.stroke.regular} is not one of", out)

    def test_plain_numbers_need_no_width_meaning(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["layers"][0]["width"] = 0.15
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)


def decide(data: dict, to: str, decision: str = "add", **fields) -> None:
    ext_of(data)["tailoring"]["decisions"].append({"decision": decision, "to": to, "by": "user", "reason": "decided in a round", **fields})


class ExtensionPathTest(unittest.TestCase):
    def test_decision_on_extensions_path_passes(self):
        data = fixture("format-1-0.json")
        decide(data, "$extensions.relief.thematic", "adapt", **{"from": "source.palette.violet"})
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)

    def test_decision_on_missing_extensions_path_fails(self):
        data = fixture("format-1-0.json"); del ext_of(data)["relief"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("'to' $extensions.relief.thematic does not exist", out)

    def test_group_style_unknown_value_fails(self):
        data = fixture("format-1-0.json")
        ext_of(data)["legendGroups"] = {"Transport": {"style": "glyphs"}}
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("legendGroups.Transport.style 'glyphs' is not one of", out)

    def test_group_style_for_unknown_group_warns(self):
        data = fixture("format-1-0.json")
        ext_of(data)["legendGroups"] = {"Mining": {"style": "pictogram"}}
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("legendGroups.Mining has no symbol", out)

    def test_relief_kind_unknown_value_fails(self):
        data = fixture("format-1-0.json")
        ext_of(data)["relief"] = {"thematic": {"kind": "shading"}}
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("relief.thematic.kind 'shading' is not one of", out)

    def test_malformed_symbol_group_does_not_crash(self):
        data = fixture("format-1-0.json"); symbol_of(data, "track")["group"] = ["Transport"]
        ext_of(data)["legendGroups"] = {"Transport": {"style": "geometric"}}
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("symbol.track: group and order", run.stdout)
        data = fixture("tailored.json"); symbol_of(data, "track")["group"] = ["Transport"]
        ext_of(data)["legendGroups"] = {"Transport": {"style": "geometric"}}
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("symbol.track: group and order", run.stdout)


class ContractTest(unittest.TestCase):
    """Products, content classes, print settings and the screen zoom rule (the contract kanevas reads)."""

    def test_report_lists_products_one_per_line(self):
        code, out, report = build(fixture("format-1-0.json"))
        self.assertNotIn("[{", report)                                    # no Python list in the report
        self.assertIn("  - Farm map — print, QGIS, A3 landscape, 1:10000, the whole farm, Kieselbach to Brunnhagen", report)

    def test_brief_that_is_no_object_does_not_crash_the_report(self):
        data = fixture("tailored.json"); ext_of(data)["tailoring"]["brief"] = "farm map"
        run, report = run_build(data)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("## Tailoring", report)

    def test_products_missing_in_1_0_fails(self):
        data = fixture("format-1-0.json"); del ext_of(data)["tailoring"]["brief"]["products"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("tailoring.brief.products needed", out)

    def test_empty_products_list_counts_as_missing(self):
        data = fixture("format-1-0.json"); ext_of(data)["tailoring"]["brief"]["products"] = []
        self.assertEqual(build(data)[0], 1)

    def test_product_with_unknown_medium_fails(self):
        data = fixture("format-1-0.json"); ext_of(data)["tailoring"]["brief"]["products"][0]["medium"] = "paper"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("medium 'paper' is not one of", out)

    def test_product_without_name_or_tool_fails_in_both_versions(self):
        for name in ("format-1-0.json", "tailored.json"):
            data = fixture(name)
            ext_of(data)["tailoring"]["brief"]["products"] = [{"medium": "print"}, "A3 map"]
            code, out, _ = build(data)
            self.assertEqual(code, 1, name + out)
            self.assertIn("name must be a non-empty string", out)
            self.assertIn("tool must be a non-empty string", out)
            self.assertIn("a product must be an object", out)

    def test_product_without_format_scale_extent_warns(self):
        data = fixture("format-1-0.json")
        for key in ("format", "scale"):
            del ext_of(data)["tailoring"]["brief"]["products"][1][key]
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("tailoring.brief.products[Web map]: format, scale missing — kanevas asks for it", out)

    def test_content_symbol_must_exist(self):
        data = fixture("format-1-0.json"); ext_of(data)["content"]["farm-track"]["symbol"] = "{symbol.railway}"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("content.farm-track: symbol '{symbol.railway}' points at no symbol group", out)

    def test_content_empty_label_or_legend_fails(self):
        data = fixture("format-1-0.json")
        ext_of(data)["content"]["farm-track"].update({"label": " ", "legend": ""})
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("content.farm-track: label must be a non-empty string", out)
        self.assertIn("content.farm-track: legend must be a non-empty string", out)

    def test_content_data_is_optional(self):
        data = fixture("format-1-0.json"); del ext_of(data)["content"]["farm-track"]["data"]
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)

    def test_content_missing_warns_with_drawn_symbols(self):
        data = fixture("format-1-0.json"); del ext_of(data)["content"]
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("content missing", out)

    def test_malformed_content_does_not_crash(self):
        data = fixture("format-1-0.json"); ext_of(data)["content"] = {"farm-track": "Farm track", "x": {"symbol": ["a"]}}
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertNotIn("Traceback", run.stderr)
        ext_of(data)["content"] = ["farm-track"]
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertNotIn("Traceback", run.stderr)

    def test_print_paper_unknown_fails(self):
        data = fixture("format-1-0.json"); ext_of(data)["print"]["paper"] = "recycled"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("print.paper: 'recycled' is not one of", out)

    def test_print_ground_must_resolve(self):
        data = fixture("format-1-0.json"); ext_of(data)["print"]["ground"] = "{role.surface.nowhere}"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("alias does not resolve: {role.surface.nowhere}", out)

    def test_print_settings_defaults_and_values(self):
        data = fixture("format-1-0.json")
        T = Tokens(data); del ext_of(data)["print"]
        self.assertEqual(print_settings(T), {"paper": "unprinted", "ground_hex": "#f6f5f2", "greyscale": True})
        del data["role"]["surface"]
        T = Tokens(data)
        self.assertEqual(print_settings(T), {"paper": "unprinted", "ground_hex": None, "greyscale": True})
        ext_of(data)["print"] = {"paper": "printed", "ground": "{palette.paper}", "greyscale": False}
        T = Tokens(data)
        self.assertEqual(print_settings(T), {"paper": "printed", "ground_hex": "#f6f5f2", "greyscale": False})
        self.assertEqual(T.errors, [])

    def test_screen_px_per_mm_must_be_positive(self):
        data = fixture("format-1-0.json"); ext_of(data)["screen"]["zoom"]["pxPerMm"] = 0
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("screen.zoom.pxPerMm: 0 must be a number above 0", out)
        self.assertEqual(build(data, "maplibre-sizes.json")[2], "")      # a rule that failed its check builds no sizes

    def test_screen_zoom_rejects_bad_types(self):
        data = fixture("format-1-0.json")
        ext_of(data)["screen"]["zoom"].update({"reference": 30, "perZoom": "1.4", "minPx": {"line": -1, "text": True, "glow": 2}})
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        for text in ("screen.zoom.reference", "screen.zoom.perZoom", "screen.zoom.minPx.line", "screen.zoom.minPx.text",
                     "unknown key glow"):
            self.assertIn(text, out)

    def test_report_names_the_contract(self):
        code, out, report = build(fixture("format-1-0.json"))
        self.assertEqual(code, 0, out)
        self.assertIn("Products: Farm map, Web map", report)
        self.assertIn("Content classes: 3", report)
        self.assertIn("Print: paper unprinted, ground #f6f5f2, greyscale on", report)
        self.assertIn("Screen zoom rule: present → maplibre-sizes.json", report)

    def test_zoom_rule_writes_maplibre_sizes(self):
        code, out, text = build(fixture("format-1-0.json"), "maplibre-sizes.json")
        self.assertEqual(code, 0, out)
        sizes = json.loads(text)
        self.assertEqual(sizes["{size.stroke.regular}"][:3], ["interpolate", ["exponential", 1.41], ["zoom"]])

    def test_no_zoom_rule_no_file(self):
        data = fixture("format-1-0.json")
        del ext_of(data)["screen"]
        code, out, text = build(data, "maplibre-sizes.json")
        self.assertEqual(code, 0, out)
        self.assertEqual(text, "")                      # run_build gives "" for a file that was not written
        _code, _out, report = build(data)
        self.assertIn("Screen zoom rule: none", report)


class GreyscaleTest(unittest.TestCase):
    """Luma of tints and touching areas, the form features that rescue them, and the line hint."""

    def test_light_meaningful_tint_fails_in_1_0(self):
        data = fixture("format-1-0.json"); add_area(data, "pale", "#f4f4f4")
        code, out, report = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.pale: luma 0.96 > 0.88 — a tint with meaning vanishes in greyscale print", out)
        self.assertIn("## Greyscale", report)
        self.assertIn("| symbol.pale | #f4f4f4 | 0.96 |", report)

    def test_light_tint_only_warns_in_legacy(self):
        data = fixture("tailored.json"); add_area(data, "pale", "#f4f4f4")
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("luma 0.96 > 0.88", out)
        self.assertIn("(required from format 1.0)", out)

    def test_tint_at_the_limit_passes(self):
        data = fixture("format-1-0.json"); add_area(data, "grey", "#e0e0e0")   # luma 0.878
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("## Greyscale\n\nnone", report)

    def test_ground_fill_is_not_a_tint(self):   # Review Focus 5
        data = fixture("format-1-0.json")
        ext_of(data)["print"] = {"paper": "printed", "ground": "{palette.paper}", "greyscale": True}
        add_area(data, "ground-area", "#f6f5f2")
        data["role"]["map"]["ground-area"]["$value"] = "{role.surface.ground}"
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertNotIn("luma", out)
        self.assertIn("## Greyscale\n\nnone", report)

    def test_opacity_mixes_the_fill_with_the_ground(self):
        data = fixture("format-1-0.json")   # a mid-grey fill at 10 % on the light ground is a light tone
        add_area(data, "veil", "#808080", layers=[{"kind": "fill", "color": "{role.map.veil}", "opacity": 0.1}])
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.veil: luma 0.91 > 0.88", out)
        ext_of(data)["print"] = {"paper": "printed", "ground": "{palette.wood}"}   # on a darker ground it passes
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)

    def test_touching_areas_too_close_fail_unless_hatched(self):
        data = fixture("format-1-0.json")
        add_area(data, "a", "#a0a0a0", touches=["b"]); add_area(data, "b", "#a5a5a5")   # luma 0.627 and 0.647
        code, out, report = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.a and symbol.b touch", out)
        self.assertIn("< 0.05", out)
        self.assertIn("| symbol.a |", report)
        symbol_of(data, "b")["layers"].append({"kind": "hatch", "color": "{role.map.track}"})
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertNotIn("touch", out)

    def test_touching_areas_far_enough_apart_pass(self):
        code, out, _ = build(fixture("format-1-0.json"))   # meadow touches wood, 0.10 apart
        self.assertEqual(code, 0, out)
        self.assertNotIn("touch", out)

    def test_pattern_layer_counts_as_form_feature(self):
        data = fixture("format-1-0.json")
        add_area(data, "a", "#a0a0a0", touches=["b"]); add_area(data, "b", "#a5a5a5")
        symbol_of(data, "a")["layers"].append({"kind": "pattern", "symbol": "{symbol.track}"})
        T = Tokens(data)   # the build does not know the kind before Task 6 and would stop at it, so call the check itself
        rows = check_greyscale(T, list(groups_with(data, "symbol")), print_settings(T))
        self.assertEqual(rows, [])
        self.assertEqual(T.errors, [])

    def test_outline_that_differs_from_both_fills_counts_as_form_feature(self):
        data = fixture("format-1-0.json")
        add_area(data, "a", "#a0a0a0", touches=["b"]); add_area(data, "b", "#a5a5a5")
        symbol_of(data, "a")["layers"][0].update({"outline": "{role.text.primary}"})   # violet, luma 0.24
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        symbol_of(data, "a")["layers"][0]["outline"] = "{role.map.b}"                  # as grey as the fills
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)

    def test_touches_may_be_written_as_path_or_alias(self):
        for ref in ("symbol.b", "{symbol.b}"):
            data = fixture("format-1-0.json")
            add_area(data, "a", "#a0a0a0", touches=[ref]); add_area(data, "b", "#a5a5a5")
            code, out, _ = build(data)
            self.assertEqual(code, 1, ref + out)
            self.assertIn("symbol.a and symbol.b touch", out)

    def test_touches_must_name_an_area_symbol(self):
        data = fixture("format-1-0.json")
        symbol_of(data, "meadow")["touches"] = ["nowhere", "track", 7]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.meadow: touches 'nowhere' points at no symbol", out)
        self.assertIn("symbol.meadow: touches 'track' is not an area symbol", out)
        self.assertIn("symbol.meadow: touches entries must be symbol ids", out)
        symbol_of(data, "meadow")["touches"] = "wood"
        run, _ = run_build(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("touches must be a list", run.stdout)
        self.assertNotIn("Traceback", run.stderr)

    def test_undeclared_close_areas_of_one_group_warn(self):
        data = fixture("format-1-0.json")
        add_area(data, "a", "#a0a0a0"); add_area(data, "b", "#a5a5a5"); add_area(data, "c", "#a5a5a5", group="Water")
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("symbol.a and symbol.b (group 'Land use') are close in grey", out)
        self.assertIn("if they touch", out)
        self.assertNotIn("symbol.c", out)   # another group: no pair
        self.assertIn("| symbol.a |", report)

    def test_similar_lines_without_form_feature_warn_only(self):
        data = fixture("format-1-0.json")
        for name, hex_colour in (("river", "#505050"), ("canal", "#555555")):
            add_line(data, name, hex_colour)
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("symbol.river and symbol.canal", out)
        self.assertIn("distinguish them", out)
        self.assertIn("| symbol.river |", report)

    def test_lines_with_a_form_difference_are_quiet(self):
        variants = {"dash": lambda s: s["layers"][0].update({"dash": [2, 1]}),
                    "width": lambda s: s["layers"][0].update({"width": 0.9}),
                    "casing": lambda s: s["layers"].insert(0, {"kind": "casing", "width": 0.1, "color": "{role.map.canal}"})}
        for name, change in variants.items():
            data = fixture("format-1-0.json")
            add_line(data, "river", "#505050"); add_line(data, "canal", "#555555")
            change(symbol_of(data, "canal"))
            code, out, _ = build(data)
            self.assertEqual(code, 0, name + out)
            self.assertNotIn("symbol.river and symbol.canal", out, name)

    def test_greyscale_false_skips(self):
        data = fixture("format-1-0.json"); add_area(data, "pale", "#f4f4f4")
        ext_of(data)["print"]["greyscale"] = False
        code, out, report = build(data)
        self.assertEqual(code, 0, out)
        self.assertNotIn("luma", out)
        self.assertIn("## Greyscale", report)
        self.assertIn("not checked", report)

    def test_malformed_symbols_do_not_crash(self):
        # call the check itself: the QGIS writer further down the build still trips over some of these layers
        data = fixture("tailored.json")
        add_area(data, "a", "#a0a0a0", layers=[{"kind": "fill"}, "x", {"kind": "fill", "color": 7}, {"kind": "glow"}])
        add_area(data, "b", "#a0a0a0", layers="none", touches="a")
        add_area(data, "c", "#a0a0a0", layers=[{"kind": "fill", "color": "{role.map.c}", "opacity": "half", "outline": 3}])
        add_area(data, "d", "#a0a0a0", layers=[{"kind": "fill", "color": "{role.map.d}"}], group=["Land use"], touches=[None, "{}"])
        add_line(data, "e", "#a0a0a0"); symbol_of(data, "e")["layers"] = [{"kind": "line", "width": "wide", "color": "{role.map.e}", "dash": "x"}]
        add_line(data, "f", "#a0a0a0"); symbol_of(data, "f")["layers"] = {"kind": "line"}
        data["symbol"]["g"] = {"$extensions": {"de.sternprodukt": {"symbol": {"form": "area", "group": "Land use", "layers": []}}}}
        T = Tokens(data)
        rows = check_greyscale(T, list(groups_with(data, "symbol")), print_settings(T))
        self.assertIsInstance(rows, list)
        self.assertIn("symbol.b: touches must be a list of symbol ids", T.errors)


class PatternTest(unittest.TestCase):
    """Layer kind `pattern`, symbols of form `special`, and the QGIS writer's way with layers it cannot draw."""

    def test_pattern_layer_passes_check_and_is_written_into_qgis(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "tokens.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(fixture("format-1-0.json"), f)
            shutil.copytree(os.path.join(HERE, "fixtures", "symbols"), os.path.join(tmp, "symbols"))
            run = subprocess.run([sys.executable, SCRIPT, path, "--out", os.path.join(tmp, "build"), "--check"],
                                 capture_output=True, encoding="utf-8")
            with open(os.path.join(tmp, "build", "qgis-symbols.xml"), encoding="utf-8") as f:
                xml = f.read()
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertNotIn("pattern layer not in qgis-symbols.xml", run.stdout)
        self.assertEqual(xml.count("Heath"), 1)
        self.assertIn('class="SimpleFill"', xml)            # the ground, under the marks
        self.assertIn('class="PointPatternFill"', xml)      # kanevas has the library draw the marks
        self.assertIn('class="SvgMarker"', xml)
        self.assertEqual(xml.count("Chapel"), 1)            # a special symbol is a QGIS symbol too

    def test_pattern_without_ground_is_written_without_a_fill_below(self):
        data = fixture("format-1-0.json"); del symbol_of(data, "heath")["layers"][0]["ground"]
        run, xml = run_build(data, "qgis-symbols.xml")
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertNotIn("pattern layer not in qgis-symbols.xml", run.stdout)
        self.assertEqual(xml.count("Heath"), 1)
        self.assertIn('class="PointPatternFill"', xml)
        heath = [x for x in ET.fromstring(xml).iter("symbol") if x.get("name", "").endswith("Heath")][0]
        self.assertEqual(["PointPatternFill"], [x.get("class") for x in heath.findall("layer")])

    def test_missing_tile_is_an_error_naming_the_path(self):
        data = fixture("format-1-0.json"); symbol_of(data, "heath")["layers"][0]["tile"] = "symbols/none.svg"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.heath: pattern tile not found: symbols/none.svg", out)

    def test_missing_tile_is_an_error_in_a_0_x_file_too(self):
        data = fixture("format-1-0.json"); del ext_of(data)["formatVersion"]
        symbol_of(data, "heath")["layers"][0]["tile"] = "symbols/none.svg"
        self.assertEqual(build(data)[0], 1)

    def test_pattern_marks_overlap_fails(self):
        data = fixture("format-1-0.json"); symbol_of(data, "heath")["layers"][0]["spacing"] = 1.0   # size is 1.2
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.heath: pattern marks overlap", out)

    def test_pattern_needs_its_keys_and_knows_its_colours(self):
        data = fixture("format-1-0.json"); layer = symbol_of(data, "heath")["layers"][0]
        del layer["size"]; layer["color"] = "{role.map.nowhere}"
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.heath: pattern layer needs size", out)
        self.assertIn("alias does not resolve: {role.map.nowhere}", out)

    def test_density_spacing_must_not_overlap_either(self):
        data = fixture("format-1-0.json"); symbol_of(data, "heath")["layers"][0]["density"] = {"1:5000": 2.0, "1:25000": 1.0}
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.heath: pattern marks overlap at 1:25000", out)

    def test_special_without_svg_is_an_error_in_1_0(self):
        data = fixture("format-1-0.json"); del symbol_of(data, "chapel")["svg"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.chapel: special symbol needs svg", out)

    def test_special_without_svg_uses_the_file_named_after_its_id_in_0_x(self):
        data = fixture("format-1-0.json"); del ext_of(data)["formatVersion"]
        del symbol_of(data, "chapel")["svg"]
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)
        self.assertIn("symbol.chapel: special symbol needs svg", out)
        self.assertIn("(required from format 1.0)", out)

    def test_special_with_a_missing_svg_is_an_error_in_both_versions(self):
        for legacy in (False, True):
            data = fixture("format-1-0.json"); symbol_of(data, "chapel")["svg"] = "symbols/none.svg"
            if legacy:
                del ext_of(data)["formatVersion"]
            code, out, _ = build(data)
            self.assertEqual(code, 1, out)
            self.assertIn("symbol.chapel: svg not found: symbols/none.svg", out)

    def test_special_needs_a_size(self):
        data = fixture("format-1-0.json"); del symbol_of(data, "chapel")["size"]
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("symbol.chapel: special symbol needs size", out)

    def test_malformed_layers_do_not_crash_the_qgis_writer(self):
        data = fixture("format-1-0.json")
        add_area(data, "a", "#a0a0a0", layers=["x", None, {"kind": "fill", "color": 7}, {"kind": "line", "width": 1, "color": ["x"]},
                                               {"kind": "fill", "color": "{role.map.a}", "opacity": "half", "outline": 3}])
        add_area(data, "b", "#a0a0a0", layers="none")
        add_line(data, "c", "#a0a0a0"); symbol_of(data, "c")["layers"] = ["x", {"kind": "casing", "width": 0.1, "color": 5}, 3,
                                                                          {"kind": "line", "width": 0.5, "color": "{role.map.c}", "dash": 4}]
        add_area(data, "d", "#a0a0a0", layers=[{"kind": "pattern", "tile": "symbols/dot.svg", "color": 9, "ground": 4, "size": 1, "spacing": 2}])
        symbol_of(data, "track")["layers"].append({"kind": "marker", "size": 2, "color": "{role.map.track}", "label": "P", "labelColor": 3})
        run, _ = run_build(data)
        self.assertNotIn("Traceback", run.stderr)


def add_line(data: dict, name: str, hex_colour: str) -> None:
    """Add palette.<name>, role.map.<name> and a plain line symbol <name> in the group "Water"."""
    data["palette"][name] = {"$type": "color", "$value": {"hex": hex_colour},
                             "$extensions": {"de.sternprodukt": {"status": "assumed", "evidence": "test"}}}
    data["role"]["map"][name] = {"$type": "color", "$value": "{palette.%s}" % name}
    layers = [{"kind": "line", "width": 0.5, "color": "{role.map.%s}" % name}]
    data["symbol"][name] = {"$extensions": {"de.sternprodukt": {"symbol": {"form": "line", "group": "Water", "order": len(data["symbol"]) + 1,
                                                                                       "layers": layers}}}}


if __name__ == "__main__":
    unittest.main()


def with_halo(data: dict, extension: dict = None) -> dict:
    """A copy of the 1.0 fixture with a role.text.halo (a tone of the palette) whose extension is `extension`."""
    data["role"]["text"]["halo"] = {"$type": "color", "$value": "{palette.paper}"}
    if extension is not None:
        data["role"]["text"]["halo"]["$extensions"] = {"de.sternprodukt": extension}
    return data


class HaloAndKnockoutTest(unittest.TestCase):
    """role.text.halo may name its media, a type role may ask for a print knockout (tokens_io reads both)."""

    MEDIA_ERROR = "role.text.halo: media must be a non-empty list of print and screen without repeats"

    def test_check_accepts_halo_media_and_knockout(self):
        data = with_halo(fixture("format-1-0.json"), {"media": ["screen"]})
        data["typography"] = {"area": {"$type": "typography", "$value": {"fontFamily": ["Fira Sans"], "fontWeight": 400,
                              "fontSize": {"value": 11, "unit": "px"}, "lineHeight": 1.25, "letterSpacing": {"value": 0, "unit": "px"}},
                              "$extensions": {"de.sternprodukt": {"printSize": "6.5pt", "status": "derived", "knockout": True}}}}
        code, out, _ = build(data)
        self.assertEqual(code, 0, out)

    def test_check_rejects_bad_media(self):
        for media in ([], ["paper"], ["screen", "screen"], "screen"):
            with self.subTest(media=media):
                code, out, _ = build(with_halo(fixture("format-1-0.json"), {"media": media}))
                self.assertEqual(code, 1, out)
                self.assertIn(self.MEDIA_ERROR, out)

    def test_check_rejects_non_bool_knockout(self):
        data = fixture("format-1-0.json")
        data["typography"] = {"area": {"$type": "typography", "$value": {"fontFamily": ["Fira Sans"], "fontWeight": 400,
                              "fontSize": {"value": 11, "unit": "px"}, "lineHeight": 1.25, "letterSpacing": {"value": 0, "unit": "px"}},
                              "$extensions": {"de.sternprodukt": {"printSize": "6.5pt", "status": "derived", "knockout": "yes"}}}}
        code, out, _ = build(data)
        self.assertEqual(code, 1, out)
        self.assertIn("typography.area: knockout must be true or false", out)
