"""web_style.py and build_assets.py: the MapLibre base style and the sprite of the mini project.

Run: python3 -m unittest tests.test_build_assets_web -v   (from the skill folder)

The style tests need no QGIS: they call web_style.maplibre_style with the mini project's tokens and data sources, changed in
memory where a case needs it. The sprite is rastered by QGIS's QtSvg (a subprocess of QGIS's Python) or by rsvg-convert; the
validator is `npx`. A test that needs a tool skips itself without it. Everything is written to /tmp.

For a Ruby reader: unittest is Minitest; `self.assertEqual(a, b)` is `assert_equal b, a`; `self.assertIn(a, b)` is
`assert_includes b, a`; `mock.patch.dict(os.environ, …)` sets environment variables for a block; `next(x for x in xs if …)` is `xs.find { … }`.
"""
import copy
import json
import os
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from qgis_test import SCRIPTS, needs_qgis, run_qgis  # noqa: E402

MINI = os.path.join(HERE, "fixtures", "mini")
SCRIPT = os.path.join(SCRIPTS, "build_assets.py")
import datasources  # noqa: E402
import map_assets  # noqa: E402
import build_assets  # noqa: E402
import qgis_run  # noqa: E402
import sprite  # noqa: E402
import tokens_io  # noqa: E402
import web_style  # noqa: E402

needs_rsvg = unittest.skipUnless(qgis_run.tool("rsvg-convert"), "rsvg-convert not installed")
needs_npx = unittest.skipUnless(qgis_run.tool("npx"), "npx not installed")
SPRITE_FILES = ["sprite.png", "sprite.json", "sprite@2x.png", "sprite@2x.json"]
SPRITE = {"heath": {"width": 9, "height": 9, "x": 0, "y": 0, "pixelRatio": 1},         # what sprite.json of the mini project holds
          "chapel": {"width": 15, "height": 15, "x": 0, "y": 10, "pixelRatio": 1}}


def mini():
    return tokens_io.load(os.path.join(MINI, "tokens.json")), datasources.load(os.path.join(MINI, "data-sources.yaml"))


def web_inputs(T):
    """(maplibre-colors.json, maplibre-sizes.json) as build_assets makes them."""
    palette = T.of_type("palette.", "color")
    hexes = map_assets.check_palette(T, palette, "")
    role_hex = {path: T.resolve(token["$value"])[1] for path, token in T.of_type("role.", "color").items()}
    return map_assets.maplibre_colors(hexes, role_hex), map_assets.maplibre_sizes(T)


def style_of(T, ds, sprite=None, sizes="rule"):
    colors, rule = web_inputs(T)
    return web_style.maplibre_style(T, ds, colors, rule if sizes == "rule" else sizes, sprite)


def of_layer(style: dict, source_layer: str) -> list:
    return [layer for layer in style["layers"] if layer.get("source-layer") == source_layer]


def png_size(path: str) -> tuple:
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    return struct.unpack(">II", head[16:24])


def run_build(tokens: str, out: str, *more: str, env: dict = None):
    result = subprocess.run([sys.executable, SCRIPT, tokens, "--out", out, *more], capture_output=True, env=env or os.environ)
    return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")


def build_sprite(T, out: str):
    """The sprite written the way build_assets writes it: the paths, [] when nothing is drawn, None without a rasteriser."""
    files = sprite.sprite_files(T)
    return None if files is None else build_assets.write_files(out, files)


def fake_tool(folder: str, name: str, script: str) -> None:
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n" + script)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)


class StyleTest(unittest.TestCase):
    def test_the_style_has_the_spec_version_one_source_and_the_glyph_url(self):
        T, ds = mini()
        style = style_of(T, ds)
        self.assertEqual(style["version"], 8)
        self.assertEqual(style["sources"], {"kanevas": {"type": "vector", "url": "pmtiles://tiles/Mini.pmtiles",
                                                        "attribution": "Synthetic test data from the carnot repository"}})
        self.assertEqual(style["glyphs"], "glyphs/{fontstack}/{range}.pbf")
        self.assertNotIn("sprite", style, "no sprite given: the style does not point at one")

    def test_style_layers_follow_data_sources_order(self):
        T, ds = mini()
        drawn = lambda style: [layer["source-layer"] for index, layer in enumerate(style["layers"])        # noqa: E731
                               if "source-layer" in layer and layer["metadata"]["kanevas:class"] != "label"
                               and (index == 0 or style["layers"][index - 1].get("source-layer") != layer["source-layer"])]
        style = style_of(T, ds, SPRITE)
        self.assertEqual(drawn(style), ["landcover", "water", "roads", "sights", "streets"])   # places is drawn by its labels only
        self.assertEqual(style["layers"][0]["type"], "background")                        # the ground of the screen
        self.assertEqual([layer["id"] for layer in style["layers"][-2:]], ["places.label", "streets.label"],
                         "labels come last, on top of everything")
        ds["layers"].reverse()
        reversed_style = style_of(T, ds, SPRITE)
        self.assertEqual(drawn(reversed_style), ["streets", "sights", "roads", "water", "landcover"], "one list gives the order")

    def test_every_layer_follows_the_class_rules_of_the_data_sources(self):
        T, ds = mini()
        style = style_of(T, ds)
        landcover = of_layer(style, "landcover")
        by_class = {}
        for layer in landcover:
            by_class.setdefault(layer["metadata"]["kanevas:class"], []).append(layer.get("filter"))
        self.assertEqual(by_class["wood"], [["==", ["get", "kind"], "wood"]])
        self.assertEqual([f for f in by_class["heath"] if f and f[0] == "=="], [["==", ["get", "kind"], "heath"]])
        self.assertEqual([layer.get("filter") for layer in of_layer(style, "water")], [None], "one class draws everything")
        ds["layers"][2]["fields"]["rank"] = "Integer"
        ds["layers"][2]["classes"] = {"field": "rank", "map": {1: "road", 2: "track"}, "else": "track"}
        ranked = style_of(T, ds)
        self.assertEqual(of_layer(ranked, "roads")[0]["filter"], ["==", ["get", "rank"], 1], "a number field compares a number")

    def test_else_layer_last(self):
        T, ds = mini()
        style = style_of(T, ds)
        for source_layer, field, mapped in (("landcover", "kind", ["wood", "heath"]), ("roads", "class", ["road", "track"])):
            layers = of_layer(style, source_layer)
            last = layers[-1]["filter"]
            self.assertEqual(last, ["!", ["any", *(["==", ["get", field], value] for value in mapped)]], source_layer)
            self.assertEqual([layer["filter"][0] for layer in layers if layer["filter"][0] == "!"],
                             ["!"] * len([layer for layer in layers if layer["filter"][0] == "!"]))
            first_else = next(index for index, layer in enumerate(layers) if layer["filter"][0] == "!")
            self.assertTrue(all(layer["filter"][0] == "!" for layer in layers[first_else:]), "nothing but the else class after it")
        self.assertEqual(of_layer(style, "landcover")[-1]["metadata"]["kanevas:class"], "heath", "drawn as the else class")
        self.assertEqual(of_layer(style, "roads")[-1]["metadata"]["kanevas:class"], "track")

    def test_casing_below_line_and_wider(self):
        T, ds = mini()
        _, sizes = web_inputs(T)
        roads = [layer for layer in of_layer(style_of(T, ds), "roads") if layer["metadata"]["kanevas:class"] == "road"]
        casing, band = roads
        self.assertLess(roads.index(casing), roads.index(band))
        self.assertEqual(casing["paint"]["line-color"], "#5a2a22")
        self.assertEqual(band["paint"]["line-color"], "#a8402f")
        edge, heavy = sizes["{size.clearance.hairline}"], sizes["{size.stroke.heavy}"]
        self.assertEqual(band["paint"]["line-width"], heavy)
        stops = lambda expression: expression[4::2]                                        # noqa: E731
        self.assertEqual(casing["paint"]["line-width"][:4], heavy[:4], "the same rule: exponential over the zoom")
        for wide, narrow, side in zip(stops(casing["paint"]["line-width"]), stops(band["paint"]["line-width"]), stops(edge)):
            self.assertAlmostEqual(wide, narrow + 2 * side, places=2)
            self.assertGreater(wide, narrow)

    def test_all_edges_lie_under_all_bands_of_the_layer(self):
        T, ds = mini()
        ds["layers"][2]["classes"]["map"]["path"] = "road"                                # a second class with an edge
        ds["layers"][2]["classes"]["map"] = {"road": "road", "path": "road", "track": "track"}
        roads = of_layer(style_of(T, ds), "roads")
        ids = [layer["id"] for layer in roads if layer["metadata"]["kanevas:class"] == "road"]
        self.assertEqual([i.rsplit(".", 1)[1] for i in ids], ["0", "0", "1", "1"], "edge, edge, band, band (symbol levels)")

    def test_a_width_is_the_zoom_rule_of_its_size_alias(self):
        T, ds = mini()
        _, sizes = web_inputs(T)
        track = next(layer for layer in of_layer(style_of(T, ds), "roads") if layer["metadata"]["kanevas:class"] == "track")
        self.assertEqual(track["paint"]["line-width"], sizes["{size.stroke.regular}"])
        self.assertEqual(track["paint"]["line-dasharray"], [4.0, 2.0], "dashes of 2 and 1 mm on a 0.5 mm line, counted in line widths")

    def test_without_a_zoom_rule_a_width_is_mm_times_px_per_mm_and_fixed(self):
        T, ds = mini()
        del tokens_io.ext(T.data)["screen"]
        style = style_of(T, ds, sizes=None)
        track = next(layer for layer in of_layer(style, "roads") if layer["metadata"]["kanevas:class"] == "track")
        self.assertEqual(track["paint"]["line-width"], round(0.5 * web_style.CSS_PX_PER_MM, 2))
        self.assertEqual(T.warnings.count("no zoom rule: fixed px"), 1, "said once, not per layer")

    def test_label_on_line_without_offset(self):
        T, ds = mini()
        ds["layers"][2]["labels"] = {"field": "class", "typography": "typography.place"}
        label = next(layer for layer in style_of(T, ds)["layers"] if layer["id"] == "roads.label")
        self.assertEqual(label["layout"]["symbol-placement"], "line")
        self.assertNotIn("text-offset", label["layout"])
        self.assertEqual(label["layout"]["text-field"], ["get", "class"])

    def test_a_point_label_uses_the_print_size_through_the_zoom_rule_and_the_token_font_and_colour(self):
        T, ds = mini()
        _, sizes = web_inputs(T)
        style = style_of(T, ds)
        label = next(layer for layer in style["layers"] if layer["id"] == "places.label")
        self.assertEqual(label["layout"]["symbol-placement"], "point")
        self.assertNotIn("text-offset", label["layout"])
        self.assertEqual(label["layout"]["text-size"], sizes["{typography.place}"], "printSize 8pt, as mm through the zoom rule (R8)")
        self.assertEqual(label["layout"]["text-font"], ["DejaVu Sans Regular"])
        self.assertEqual(label["layout"]["text-line-height"], 1.25)
        self.assertEqual(label["paint"], {"text-color": "#2d2a3e"})
        self.assertEqual(label["source-layer"], "places")

    def test_label_halo_and_uppercase_come_from_the_tokens(self):
        T, ds = mini()
        T.flat["role.text.halo"] = {"$type": "color", "$value": "{palette.paper}"}
        tokens_io.ext(T.data["typography"]["place"])["textTransform"] = "uppercase"
        tokens_io.ext(T.data["typography"]["place"])["letterSpacingEm"] = 0.1
        T.data["typography"]["place"]["$value"]["fontWeight"] = 700
        T.data["typography"]["place"]["$value"]["fontStyle"] = "italic"
        label = style_of(T, ds)["layers"][-1]
        self.assertEqual(label["paint"]["text-halo-color"], "#f4f1e6")
        self.assertIsInstance(label["paint"]["text-halo-width"], list)
        self.assertEqual(label["layout"]["text-transform"], "uppercase")
        self.assertEqual(label["layout"]["text-letter-spacing"], 0.1)
        self.assertEqual(label["layout"]["text-font"], ["DejaVu Sans Bold Italic"])

    def test_screen_only_halo_in_maplibre(self):
        T, ds = mini()
        T.flat["role.text.halo"] = {"$type": "color", "$value": "{palette.paper}",
                                    "$extensions": {"de.sternprodukt": {"media": ["screen"]}}}
        label = style_of(T, ds)["layers"][-1]
        self.assertEqual(label["paint"]["text-halo-color"], "#f4f1e6")
        self.assertIsInstance(label["paint"]["text-halo-width"], list)

    def test_print_only_halo_not_in_maplibre(self):
        T, ds = mini()
        T.flat["role.text.halo"] = {"$type": "color", "$value": "{palette.paper}",
                                    "$extensions": {"de.sternprodukt": {"media": ["print"]}}}
        label = style_of(T, ds)["layers"][-1]
        self.assertEqual(label["paint"], {"text-color": "#2d2a3e"})

    def test_pattern_without_sprite_falls_back_to_ground(self):                # no QGIS needed
        T, ds = mini()
        colors, _ = web_inputs(T)
        style = style_of(T, ds)
        heath = [layer for layer in of_layer(style, "landcover") if layer["metadata"]["kanevas:class"] == "heath"]
        self.assertTrue(heath)
        self.assertTrue(all("fill-pattern" not in layer["paint"] for layer in heath))
        self.assertIn("#e3d79a", [layer["paint"].get("fill-color") for layer in heath], "the ground colour is drawn")
        self.assertIn("pattern heath: no sprite, ground colour only", T.warnings)
        self.assertIn("special chapel: no sprite, drawn as a circle", T.warnings)
        sights = of_layer(style, "sights")                       # a point without its image stays visible (Review Focus 3)
        self.assertEqual([layer["type"] for layer in sights], ["circle"])
        self.assertEqual(sights[0]["paint"]["circle-color"], colors["{role.map.chapel}"])
        self.assertIsInstance(sights[0]["paint"]["circle-radius"], list, "its size goes through the zoom rule")

    def test_with_a_sprite_the_pattern_is_a_fill_pattern_and_the_special_an_icon(self):
        T, ds = mini()
        style = style_of(T, ds, SPRITE)
        self.assertEqual(style["sprite"], "sprite")
        self.assertEqual(T.warnings, [])
        heath = [layer for layer in of_layer(style, "landcover") if layer["metadata"]["kanevas:class"] == "heath"]
        self.assertEqual([layer["paint"] for layer in heath if "fill-pattern" in layer["paint"]], [{"fill-pattern": "heath"}] * 2)
        chapel = of_layer(style, "sights")[0]
        self.assertEqual(chapel["type"], "symbol")
        self.assertEqual(chapel["layout"]["icon-image"], "chapel")
        stops = chapel["layout"]["icon-size"][4::2]
        self.assertTrue(all(0 < size for size in stops))
        self.assertAlmostEqual(stops[len(stops) // 2], 4 * 3.78 / 15, places=2, msg="at the reference zoom the image has its own size")

    def test_ticks_become_a_dashed_line(self):
        T, ds = mini()
        tokens_io.ext(T.data)["content"]["rail"] = {"label": "Rail", "symbol": "{symbol.rail}", "legend": "Rail"}
        T.data["symbol"]["rail"] = {"$description": "Rail", "$extensions": {"de.sternprodukt": {"symbol": {
            "form": "line", "group": "Transport", "order": 8, "layers": [
                {"kind": "line", "width": "{size.stroke.regular}", "color": "{role.map.track}"},
                {"kind": "ticks", "interval": 2, "tick": {"length": 1.2, "width": 0.3, "color": "{role.map.track}"}}]}}}}
        ds["layers"][2]["classes"]["map"]["rail"] = "rail"
        rail = [layer for layer in of_layer(style_of(T, ds), "roads") if layer["metadata"]["kanevas:class"] == "rail"]
        self.assertEqual(len(rail), 2)
        ticks = rail[1]
        self.assertEqual(ticks["paint"]["line-dasharray"], [0.25, 1.417], "a tie 0.3 mm thick every 2 mm, in widths of 1.2 mm")
        self.assertEqual(ticks["layout"]["line-cap"], "butt")
        self.assertEqual(ticks["paint"]["line-width"][:3], ["interpolate", ["exponential", 1.41], ["zoom"]])

    def test_a_class_without_a_symbol_is_an_error_not_a_missing_layer(self):
        T, ds = mini()
        tokens_io.ext(T.data)["content"]["heath"]["symbol"] = "{symbol.heathh}"        # heath is the else class of landcover
        with self.assertRaisesRegex(ValueError, "layer landcover: content class heath names no symbol of tokens.json"):
            style_of(T, ds)

    def test_without_qgis_a_broken_symbol_alias_stops_the_build_as_with_qgis(self):    # Review Focus 3: two verdicts for one input
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "project")
            shutil.copytree(MINI, folder)
            path = os.path.join(folder, "tokens.json")
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data["$extensions"]["de.sternprodukt"]["content"]["heath"]["symbol"] = "{symbol.heathh}"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            out = os.path.join(tmp, "build")
            code, stdout, stderr = run_build(path, out, "--data-sources", os.path.join(folder, "data-sources.yaml"),
                                             env={**os.environ, "KANEVAS_NO_QGIS": "1"})
            self.assertEqual(code, 1, stdout + stderr)
            self.assertIn("error: content class 'heath': symbol '{symbol.heathh}' names no symbol group of tokens.json", stdout.splitlines())
            self.assertFalse(os.path.exists(out))

    def test_a_hatch_is_not_dropped_without_a_word(self):
        T, ds = mini()
        T.data["symbol"]["water"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"].append(
            {"kind": "hatch", "color": "{role.map.road}", "width": 0.2, "angle": 45, "spacing": 1.5})
        style_of(T, ds)
        self.assertIn("symbol.water: a hatch layer is not drawn on the web (use a pattern for hatching)", T.warnings)

    def test_a_class_that_cannot_go_on_the_geometry_is_refused(self):
        T, ds = mini()
        ds["layers"][0]["classes"] = {"field": "kind", "map": {"wood": "chapel"}, "else": "wood"}
        with self.assertRaisesRegex(ValueError, "layer landcover: class chapel is drawn as a marker, which cannot go on a polygon layer"):
            style_of(T, ds)

    def test_a_marker_symbol_becomes_a_circle(self):
        T, ds = mini()
        tokens_io.ext(T.data)["content"]["spot"] = {"label": "Spot", "symbol": "{symbol.spot}", "legend": "Spot"}
        T.data["symbol"]["spot"] = {"$description": "Spot", "$extensions": {"de.sternprodukt": {"symbol": {
            "form": "point", "group": "Sights", "order": 9, "layers": [
                {"kind": "marker", "size": 3, "color": "{role.map.road}", "outline": "{role.text.primary}"}]}}}}
        ds["layers"][3]["content"] = "spot"
        circle = of_layer(style_of(T, ds), "sights")[0]
        self.assertEqual(circle["type"], "circle")
        self.assertEqual(circle["paint"]["circle-color"], "#a8402f")
        self.assertEqual(circle["paint"]["circle-stroke-color"], "#2d2a3e")
        self.assertEqual(circle["paint"]["circle-radius"][4::2][6], round(3 * 3.78 / 2, 3), "half the size, the diameter in px, at zoom 14")


class ClassConditionsTest(unittest.TestCase):
    def test_qml_and_the_web_style_have_one_source_of_class_rules(self):
        _, ds = mini()
        roads = ds["layers"][2]
        self.assertEqual(datasources.class_conditions(roads),
                         [("road", "equals", "class", "road"), ("track", "equals", "class", "track"), ("track", "else", "class", None)])
        self.assertEqual(datasources.class_rules(roads), [("road", "\"class\" = 'road'"), ("track", "\"class\" = 'track'"), ("track", "ELSE")])
        self.assertEqual(datasources.class_conditions(ds["layers"][1]), [("water", "all", None, None)])
        self.assertEqual(datasources.class_rules(ds["layers"][1]), [("water", "TRUE")])


class ValidatorTest(unittest.TestCase):
    def build(self, tmp: str, env: dict = None):
        out = os.path.join(tmp, "build")
        code, stdout, stderr = run_build(os.path.join(MINI, "tokens.json"), out, "--data-sources", os.path.join(MINI, "data-sources.yaml"),
                                         env=env)
        return out, code, stdout, stderr

    @needs_npx
    def test_style_validates(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, code, stdout, stderr = self.build(tmp)
            self.assertEqual(code, 0, stdout + stderr)
            self.assertEqual(web_style.validate_style(os.path.join(out, "maplibre-style.json")), [])
            self.assertIn("maplibre-style.json: valid (MapLibre style spec)", stdout.splitlines())
            bad = os.path.join(tmp, "bad.json")
            with open(bad, "w", encoding="utf-8") as f:
                json.dump({"version": 8, "sources": {}, "layers": [{"id": "a", "type": "fill"}]}, f)
            found = web_style.validate_style(bad)
            self.assertEqual(len(found), 1)
            self.assertTrue(found[0].startswith(f"{bad}:"), found)
            self.assertIn('missing required property "source"', found[0])

    def test_validator_missing_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = os.path.join(tmp, "bin")
            os.makedirs(empty)
            out, code, stdout, stderr = self.build(tmp, env={**os.environ, "PATH": empty, "HOME": tmp})
            self.assertEqual(code, 0, stdout + stderr)
            self.assertIn("not checked: npx missing", stdout.splitlines())
            self.assertTrue(os.path.isfile(os.path.join(out, "maplibre-style.json")), "the style is written, unchecked")
        with mock.patch.object(qgis_run, "tool", return_value=None):
            self.assertEqual(web_style.validate_style("whatever.json"), web_style.NPX_MISSING)

    def test_the_npm_packages_npx_fetches_are_pinned_to_an_exact_version(self):      # final review I3
        self.assertEqual(web_style.VALIDATOR, ("-p", "@maplibre/maplibre-gl-style-spec@27.4.0", "gl-style-validate"))
        self.assertEqual(web_style.FONTNIK, ("-p", "fontnik@0.7.7", "build-glyphs"))

    @unittest.skipUnless(os.name == "posix", "the fake npx is a shell script")
    def test_the_fake_npx_is_asked_for_the_pinned_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = os.path.join(tmp, "bin")
            os.makedirs(bin_dir)
            fake_tool(bin_dir, "npx", f'echo "$@" > "{tmp}/args"\nexit 0\n')
            with mock.patch.dict(os.environ, {"PATH": bin_dir + os.pathsep + os.environ["PATH"]}):
                self.assertEqual(web_style.validate_style("style.json"), [])
            with open(os.path.join(tmp, "args"), encoding="utf-8") as f:
                self.assertRegex(f.read(), r"^--yes -p @maplibre/maplibre-gl-style-spec@27\.4\.0 gl-style-validate style\.json\n$")

    @unittest.skipUnless(os.name == "posix", "the fake npx is a shell script")
    def test_validator_errors_stop_the_build_and_write_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = os.path.join(tmp, "bin")
            os.makedirs(bin_dir)
            fake_tool(bin_dir, "npx", 'for last; do :; done\necho "$last:1: layers[0]: the validator does not like this"\nexit 1\n')
            out, code, stdout, stderr = self.build(tmp, env={**os.environ, "PATH": bin_dir + os.pathsep + os.environ["PATH"]})
            self.assertEqual(code, 1, stdout)
            self.assertIn("error: maplibre-style.json: layers[0]: the validator does not like this", stdout.splitlines())
            self.assertIn("nothing written", stdout)
            self.assertFalse(os.path.exists(out))

    @unittest.skipUnless(os.name == "posix", "the fake npx is a shell script")
    def test_an_npx_that_cannot_run_the_validator_has_its_own_line(self):      # offline without the package
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = os.path.join(tmp, "bin")
            os.makedirs(bin_dir)
            fake_tool(bin_dir, "npx", "echo 'npm error network' >&2\nexit 1\n")
            style = os.path.join(tmp, "style.json")
            with open(style, "w", encoding="utf-8") as f:
                f.write("{}")
            env = {**os.environ, "PATH": bin_dir + os.pathsep + os.environ["PATH"]}
            with mock.patch.dict(os.environ, env):
                self.assertEqual(web_style.validate_style(style), web_style.NPX_FAILED)
            out, code, stdout, stderr = self.build(tmp, env=env)
            self.assertEqual(code, 0, stdout + stderr)
            lines = stdout.splitlines()
            self.assertIn("not checked: npx could not run the validator", lines)
            self.assertNotIn("not checked: npx missing", lines, "npx is there: it only could not run")
            self.assertTrue(os.path.isfile(os.path.join(out, "maplibre-style.json")), "the style is written, unchecked")


class LabelsTest(unittest.TestCase):
    """R6: the labels are drawn only where something can make their glyphs (build_pbf_glyphs, or npx); the style says so."""

    def test_without_labels_the_style_has_no_text_layers_and_no_glyph_url(self):
        T, ds = mini()
        colors, sizes = web_inputs(T)
        plain = web_style.maplibre_style(T, ds, colors, sizes, None, labels=False)
        self.assertNotIn("glyphs", plain)
        self.assertEqual([layer["id"] for layer in plain["layers"] if "text-field" in layer.get("layout", {})], [])
        full = web_style.maplibre_style(T, ds, colors, sizes)
        self.assertEqual(full["glyphs"], "glyphs/{fontstack}/{range}.pbf")
        self.assertEqual([layer["id"] for layer in full["layers"] if "text-field" in layer.get("layout", {})],
                         ["places.label", "streets.label"])
        self.assertEqual(len(full["layers"]) - len(plain["layers"]), 2, "only the label layers differ")

    def test_the_attributions_of_the_data_layers_go_into_the_source_once_and_escaped(self):
        T, ds = mini()
        ds["layers"][0]["attribution"] = "Data © A & B <x>"
        ds["layers"][1]["attribution"] = "Data © A & B <x>"
        style = style_of(T, ds)
        self.assertEqual(style["sources"]["kanevas"]["attribution"],
                         "Data © A &amp; B &lt;x&gt; | Synthetic test data from the carnot repository")

    @unittest.skipUnless(os.name == "posix", "the fake tools are shell scripts")
    def test_the_glyph_builder_is_build_pbf_glyphs_then_npx_then_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            bins = {name: os.path.join(tmp, name) for name in ("both", "npx", "none")}
            for folder in bins.values():
                os.makedirs(folder)
            fake_tool(bins["both"], "build_pbf_glyphs", "exit 0\n")
            fake_tool(bins["both"], "npx", "exit 0\n")
            fake_tool(bins["npx"], "npx", "exit 0\n")
            for key, expected in (("both", "build_pbf_glyphs"), ("npx", "npx"), ("none", None)):
                with mock.patch.dict(os.environ, {"PATH": bins[key], "HOME": tmp}):
                    found = web_style.glyph_builder()
                    self.assertEqual(found[0] if found else None, expected, key)
                    if found:
                        self.assertEqual(found[1], os.path.join(bins[key], expected))

    @unittest.skipUnless(os.name == "posix", "the fake tools are shell scripts")
    def test_the_build_turns_the_labels_off_loudly_without_a_glyph_builder(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty, with_tool = os.path.join(tmp, "empty"), os.path.join(tmp, "with")
            os.makedirs(empty)
            os.makedirs(with_tool)
            fake_tool(with_tool, "build_pbf_glyphs", "exit 0\n")
            tokens, sources = os.path.join(MINI, "tokens.json"), os.path.join(MINI, "data-sources.yaml")
            code, stdout, stderr = run_build(tokens, os.path.join(tmp, "off"), "--data-sources", sources,
                                             env={**os.environ, "PATH": empty, "HOME": tmp, "KANEVAS_NO_QGIS": "1"})
            self.assertEqual(code, 0, stdout + stderr)
            self.assertIn("labels off: no glyph builder", stdout.splitlines())
            with open(os.path.join(tmp, "off", "maplibre-style.json"), encoding="utf-8") as f:
                off = json.load(f)
            self.assertNotIn("glyphs", off)
            self.assertFalse([layer for layer in off["layers"] if layer["type"] == "symbol" and "text-field" in layer["layout"]])
            code, stdout, stderr = run_build(tokens, os.path.join(tmp, "on"), "--data-sources", sources,
                                             env={**os.environ, "PATH": with_tool, "HOME": tmp, "KANEVAS_NO_QGIS": "1"})
            self.assertEqual(code, 0, stdout + stderr)
            self.assertNotIn("labels off: no glyph builder", stdout.splitlines())
            with open(os.path.join(tmp, "on", "maplibre-style.json"), encoding="utf-8") as f:
                self.assertIn("places.label", [layer["id"] for layer in json.load(f)["layers"]])


class SpriteTest(unittest.TestCase):
    EXPECTED = {"chapel": (15, 15), "heath": (9, 9)}                # 4 mm and 2.5 mm at 3.78 px/mm, whole px

    def check_sprite(self, folder: str, written: list) -> None:
        self.assertEqual([os.path.basename(path) for path in written], SPRITE_FILES)
        with open(os.path.join(folder, "sprite.json"), encoding="utf-8") as f:
            one = json.load(f)
        with open(os.path.join(folder, "sprite@2x.json"), encoding="utf-8") as f:
            two = json.load(f)
        self.assertEqual(sorted(one), ["chapel", "heath"])
        self.assertEqual(sorted(two), ["chapel", "heath"])
        for name, (width, height) in self.EXPECTED.items():
            self.assertEqual((one[name]["width"], one[name]["height"], one[name]["pixelRatio"]), (width, height, 1), name)
            self.assertEqual((two[name]["width"], two[name]["height"], two[name]["pixelRatio"]), (2 * width, 2 * height, 2), name)
            self.assertEqual((two[name]["x"], two[name]["y"]), (2 * one[name]["x"], 2 * one[name]["y"]), name)
        atlas = (max(w for w, _ in self.EXPECTED.values()), sum(h for _, h in self.EXPECTED.values()) + 1)
        self.assertEqual(png_size(os.path.join(folder, "sprite.png")), atlas)
        self.assertEqual(png_size(os.path.join(folder, "sprite@2x.png")), (2 * atlas[0], 2 * atlas[1]))

    @needs_qgis
    def test_sprite_has_pattern_and_special_at_two_ratios(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run_qgis("import json, sys\nimport build_assets, sprite, tokens_io\n"
                                      "print(json.dumps(build_assets.write_files(sys.argv[2], sprite.sprite_files(tokens_io.load(sys.argv[1])))))\n"
                                      "print(sprite.rasteriser())\n", os.path.join(MINI, "tokens.json"), tmp)
            self.assertEqual(code, 0, out + err)
            lines = out.strip().splitlines()
            self.assertEqual(lines[-1], "qtsvg")
            self.check_sprite(tmp, json.loads(lines[-2]))
            code, out, err = run_qgis(
                "import json, os, sys\nfrom qgis.PyQt.QtGui import QImage\nimport qgis_run\nqgis_run.start()\n"
                "image = QImage(os.path.join(sys.argv[1], 'sprite@2x.png'))\n"
                "index = json.load(open(os.path.join(sys.argv[1], 'sprite@2x.json')))\n"
                "def pixel(name, dx, dy):\n    e = index[name]\n    c = image.pixelColor(e['x'] + dx, e['y'] + dy)\n    return [c.red(), c.green(), c.blue(), c.alpha()]\n"
                "heath = index['heath']\n"
                "marks = [pixel('heath', x, y) for x in range(heath['width']) for y in range(heath['height'])]\n"
                "print(json.dumps({'corner': pixel('heath', 0, 0), 'chapel_body': pixel('chapel', 15, 20),\n"
                "                  'violet': sum(1 for m in marks if m[3] > 100 and abs(m[0] - 0x7a) < 30 and abs(m[2] - 0x8c) < 30)}))\n", tmp)
            self.assertEqual(code, 0, out + err)
            found = json.loads(out.strip().splitlines()[-1])
            self.assertEqual(found["corner"][3], 0, "the ground of a pattern is the style's fill: the cell is transparent")
            self.assertEqual(found["chapel_body"], [0xf4, 0xf1, 0xe6, 255], "the special symbol is drawn in its token colours")
            self.assertGreater(found["violet"], 0, "the pattern mark is drawn in its token colour")

    @needs_rsvg
    def test_sprite_with_rsvg_without_qgis(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}):
            self.assertEqual(sprite.rasteriser(), "rsvg")
            T, _ = mini()
            self.check_sprite(tmp, build_sprite(T, tmp))

    def test_without_both_there_is_no_sprite(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}), \
                mock.patch.object(qgis_run, "tool", return_value=None):
            self.assertIsNone(sprite.rasteriser())
            T, _ = mini()
            self.assertIsNone(build_sprite(T, tmp))
            self.assertEqual(os.listdir(tmp), [])

    @needs_rsvg
    def test_a_tokens_file_without_pattern_or_special_symbol_has_nothing_to_draw(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}):
            T, _ = mini()
            del T.data["symbol"]["heath"], T.data["symbol"]["chapel"]
            self.assertEqual(build_sprite(T, tmp), [])
            self.assertEqual(os.listdir(tmp), [])

    @needs_rsvg
    def test_an_unreadable_drawing_is_left_out_with_a_warning(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}):
            T, _ = mini()
            T.data["symbol"]["chapel"]["$extensions"]["de.sternprodukt"]["symbol"]["svg"] = "symbols/missing.svg"
            build_sprite(T, tmp)
            with open(os.path.join(tmp, "sprite.json"), encoding="utf-8") as f:
                self.assertEqual(list(json.load(f)), ["heath"])
            self.assertIn("symbol.chapel: drawing symbols/missing.svg not readable — not in the sprite", T.warnings)

    @needs_rsvg
    def test_the_sprite_is_the_same_bytes_every_run(self):
        T, _ = mini()
        with mock.patch.dict(os.environ, {"KANEVAS_NO_QGIS": "1"}):
            first, second = sprite.sprite_files(T), sprite.sprite_files(T)
        self.assertEqual(first, second)


class SpriteNamesTest(unittest.TestCase):
    """Two symbols must not make one image name: the later would be drawn with the image of the first, silently."""

    @staticmethod
    def collide_nested(T):                                      # ("symbol", "a-b") and ("symbol", "a", "b") are both `a-b`
        T.data["symbol"]["a-b"] = copy.deepcopy(T.data["symbol"]["chapel"])
        T.data["symbol"]["a"] = {"b": copy.deepcopy(T.data["symbol"]["chapel"])}

    @staticmethod
    def collide_second_pattern(T):                              # heath's second pattern is `heath-2`, so is a symbol of that name
        layers = T.data["symbol"]["heath"]["$extensions"]["de.sternprodukt"]["symbol"]["layers"]
        layers.append(copy.deepcopy(next(layer for layer in layers if layer["kind"] == "pattern")))
        T.data["symbol"]["heath-2"] = copy.deepcopy(T.data["symbol"]["chapel"])

    def test_two_symbols_that_make_one_name_are_refused_with_both_named(self):
        T, _ = mini()
        self.collide_nested(T)
        with self.assertRaises(ValueError) as raised:
            sprite.check_names(T)
        self.assertEqual(str(raised.exception), "sprite name 'a-b' is made by symbol.a-b and symbol.a.b: rename one of them")

    def test_a_second_pattern_layer_named_like_a_symbol_is_refused(self):
        T, _ = mini()
        self.collide_second_pattern(T)
        with self.assertRaises(ValueError) as raised:
            sprite.check_names(T)
        self.assertEqual(str(raised.exception),
                         "sprite name 'heath-2' is made by symbol.heath (its pattern 2) and symbol.heath-2: rename one of them")

    def test_the_mini_project_has_no_collision(self):
        T, _ = mini()
        self.assertEqual(sprite.names(T), [("heath", "symbol.heath"), ("chapel", "symbol.chapel")])
        sprite.check_names(T)

    def test_the_build_stops_on_a_collision_with_or_without_a_rasteriser(self):       # one verdict on every machine
        for env in ({}, {"KANEVAS_NO_QGIS": "1", "PATH": "/nonexistent"}):
            with self.subTest(env=env), tempfile.TemporaryDirectory() as tmp:
                folder = os.path.join(tmp, "project")
                shutil.copytree(MINI, folder)
                path = os.path.join(folder, "tokens.json")
                T = tokens_io.load(path)
                self.collide_nested(T)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(T.data, f)
                out = os.path.join(tmp, "build")
                code, stdout, stderr = run_build(path, out, env={**os.environ, **env})
                self.assertEqual(code, 1, stdout + stderr)
                self.assertIn("error: sprite name 'a-b' is made by symbol.a-b and symbol.a.b: rename one of them", stdout.splitlines())
                self.assertFalse(os.path.exists(out), "nothing is written")

    def test_the_names_are_checked_once_per_build_with_or_without_a_sprite(self):
        T, ds = mini()
        colors, sizes = web_inputs(T)
        for with_sprite in (True, False):
            for how in ("rsvg", None):                              # a rasteriser or none: the names are checked all the same
                with self.subTest(sprite=with_sprite, rasteriser=how), \
                        mock.patch.object(sprite, "check_names", wraps=sprite.check_names) as check, \
                        mock.patch.object(sprite, "rasteriser", return_value=how), \
                        mock.patch.object(sprite, "sprite_images", return_value=[]):
                    build_assets.web_texts(T, ds, colors, sizes, with_sprite)
                    self.assertEqual(check.call_count, 1)

    def test_sprite_files_checks_the_names_also_without_a_rasteriser(self):          # for a caller that is not build_assets
        T, _ = mini()
        self.collide_nested(T)
        with mock.patch.object(sprite, "rasteriser", return_value=None), self.assertRaises(ValueError):
            sprite.sprite_files(T)


class WriteFilesTest(unittest.TestCase):
    def test_text_and_bytes_are_written_as_they_are_with_their_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "build")
            written = build_assets.write_files(out, {"a.json": "{}\n", "styles/b.qml": "ü\n", "sprite.png": b"\x89PNG\r\n"})
            self.assertEqual([os.path.relpath(path, out) for path in written], ["a.json", os.path.join("styles", "b.qml"), "sprite.png"])
            with open(written[0], "rb") as f:
                self.assertEqual(f.read(), b"{}\n", "text has \\n line ends on every system")
            with open(written[1], "rb") as f:
                self.assertEqual(f.read(), "ü\n".encode("utf-8"))
            with open(written[2], "rb") as f:
                self.assertEqual(f.read(), b"\x89PNG\r\n")

    def test_the_sprite_has_no_writer_of_its_own(self):
        self.assertFalse(hasattr(sprite, "build_sprite"))
        self.assertFalse(hasattr(web_style, "build_sprite"))


if __name__ == "__main__":
    unittest.main()
